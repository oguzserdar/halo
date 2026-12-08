module cell_b03295 (
    input clk,
    input reset,
    input ld,
    input shift,
    input [3:0] data,
    output ser_out
);
  reg [3:0] r;
  always @(posedge clk) begin
    if (reset) r <= 4'd0;
    else if (ld) r <= data;
    else if (shift) r <= {1'b0, r[3:1]};
  end
  assign ser_out = r[0];
endmodule
