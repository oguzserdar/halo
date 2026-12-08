module seq_detect1011 (
  input clk,
  input rst,
  input x,
  output reg hit
);
  reg [2:0] h;
  always @(posedge clk) begin
    if (rst) begin
      h <= 3'b000;
      hit <= 1'b0;
    end else begin
      hit <= ({h, x} == 4'b1011);
      h <= {h[1:0], x};
    end
  end
endmodule
