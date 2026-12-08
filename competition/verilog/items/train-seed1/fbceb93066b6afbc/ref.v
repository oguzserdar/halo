module stage_de2965 (
    input clk,
    input srst_n,
    input step,
    output reg [1:0] cnt,
    output done
);
  reg t;
  wire last = (cnt == 2'd3);
  always @(posedge clk) begin
    if (!srst_n) begin cnt <= 2'd0; t <= 1'b0; end
    else begin
      t <= step && last;
      if (step) cnt <= last ? 2'd0 : cnt + 1'b1;
    end
  end
  assign done = t;
endmodule
