module logic_42d110 (
    input clk,
    input reset_n,
    input ld,
    input shift,
    input [7:0] data,
    output ser_out
);
  reg [7:0] r;
  always @(posedge clk) begin
    if (!reset_n) r <= 8'd0;
    else if (ld) r <= data;
    else if (shift) r <= {1'b0, r[7:1]};
  end
  assign ser_out = r[0];
endmodule
