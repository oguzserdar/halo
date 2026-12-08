module logic_42edb9 (
    input clk,
    input reset,
    input ld,
    input shift,
    input [5:0] data,
    output ser_out
);
  reg [5:0] r;
  always @(posedge clk) begin
    if (reset) r <= 6'd0;
    else if (ld) r <= data;
    else if (shift) r <= {1'b0, r[5:1]};
  end
  assign ser_out = r[0];
endmodule
