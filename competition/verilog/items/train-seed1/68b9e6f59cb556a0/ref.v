module cell_9c6610 (
    input clk,
    input clr_n,
    input ce,
    output reg [2:0] q,
    output tc
);
  wire last = (q == 3'd7);
  always @(posedge clk) begin
    if (!clr_n) begin q <= 3'd0; end
    else begin
      if (ce) q <= last ? 3'd0 : q + 1'b1;
    end
  end
  assign tc = last;
endmodule
