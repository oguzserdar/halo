module stage_751962 (
    input clk,
    input reset_n,
    input [1:0] ctl,
    output [1:0] flags
);
  reg [2:0] st;
  reg [1:0] o;
  always @(posedge clk) begin
    if (!reset_n) st <= 3'd0;
    else
      case (st)
        3'd0: case (ctl) 2'd0: st <= 3'd2; 2'd1: st <= 3'd3; 2'd2: st <= 3'd5; 2'd3: st <= 3'd4; endcase
        3'd1: case (ctl) 2'd0: st <= 3'd3; 2'd1: st <= 3'd1; 2'd2: st <= 3'd4; 2'd3: st <= 3'd3; endcase
        3'd2: case (ctl) 2'd0: st <= 3'd5; 2'd1: st <= 3'd4; 2'd2: st <= 3'd5; 2'd3: st <= 3'd5; endcase
        3'd3: case (ctl) 2'd0: st <= 3'd2; 2'd1: st <= 3'd3; 2'd2: st <= 3'd5; 2'd3: st <= 3'd0; endcase
        3'd4: case (ctl) 2'd0: st <= 3'd5; 2'd1: st <= 3'd4; 2'd2: st <= 3'd0; 2'd3: st <= 3'd5; endcase
        3'd5: case (ctl) 2'd0: st <= 3'd5; 2'd1: st <= 3'd1; 2'd2: st <= 3'd1; 2'd3: st <= 3'd1; endcase
        default: st <= 3'd0;
      endcase
  end
  always @* begin
    case (st)
      3'd0: o = 2'd3;
      3'd1: o = 2'd2;
      3'd2: o = 2'd0;
      3'd3: o = 2'd2;
      3'd4: o = 2'd0;
      3'd5: o = 2'd2;
      default: o = 2'd0;
    endcase
  end
  assign flags = o;
endmodule
